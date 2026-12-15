# SQLXML: `Connection.createSQLXML` and Object Lifecycle

## Learning Objectives

JDBC supports mapping the **SQL XML** data type to `java.sql.SQLXML`. When you want to create a new XML value from Java to store in a database XML column, `Connection.createSQLXML()` is the standard factory; it creates an SQLXML object **containing no data yet**, and the application then initializes its content using **one** write method such as `setString`, `setCharacterStream`, `setBinaryStream`, or `setResult`.

A key characteristic: `SQLXML` has strict **read/write state**. You should not treat it like a string that can be rewritten and re-read repeatedly. It may be implemented by the driver as a **logical pointer/locator** to an XML value managed by the database, with a lifecycle tied to the `Connection` and transaction.

After this lesson, you will be able to:

- Distinguish `SQLXML`, `String`, XML `Source`/`Result`, and an SQL `XML` column.
- Call `Connection.createSQLXML()`, understand the initially empty object, and avoid confusing it with `ResultSet.getSQLXML(...)` (which retrieves stored XML).
- Choose **one** initialization method: `setString`, `setCharacterStream`, `setBinaryStream`, or `setResult`; complete the stream/result at the proper time.
- Use `PreparedStatement.setSQLXML` to bind to an SQL statement without concatenating XML content into SQL strings.
- Understand **readable / not readable / writable / not writable / freed** per Javadoc; perform read/write operations **at most once per chosen direction**.
- Manage `free()`, closing writers/streams, transaction/connection lifetime, `SQLException`, and `SQLFeatureNotSupportedException`.
- Distinguish **Java 17–25** (cleanup via `free()`) from **JDK 26+** (SQLXML newly extends `AutoCloseable`, with `close()` calling `free()` by default).
- Know how to use `Source`/`Result` with DOM, SAX, StAX, and Stream XML APIs, as well as mitigate XXE risks when XML is untrusted.
- Compile and run a standalone **Java 17+** example requiring no database: simulating `Connection.createSQLXML()`, testing single initialization, single read, streaming, freeing, and StAX character escaping.

**Special Note:** Only use APIs and knowledge **still applicable in current Java/JDBC**. Lifecycle rules are verified against Java SE 26 Javadoc with compatibility checked against Java SE 17. Any code requiring a database/driver or compiling only on Java 26+ is explicitly noted; do not treat mock code as a real JDBC driver.

## 1. What is SQLXML?

`SQLXML` is an interface in package `java.sql`, module `java.sql`. It represents a value of type **SQL XML** in JDBC mapping. It is an **interface**, not a class you normally construct with `new SQLXML(...)`.

```java
import java.sql.Connection;
import java.sql.SQLXML;

SQLXML value = connection.createSQLXML();
```

This is a snippet **inside a method** where `connection` already exists, not a standalone program. `createSQLXML()` creates an object implementing `SQLXML`. Initially, this object **has no XML content initialized**.

Some DBs have a native XML column/type and optimized storage; some databases/drivers **do not support** the SQL XML type or `createSQLXML`. Therefore, the standard API existing in the JDK **does not mean every driver executes it successfully**.

### SQLXML is not identical to raw XML text

| Concept | Role |
| --- | --- |
| `java.sql.SQLXML` | JDBC object mapping the SQL XML type, with its own state and resources |
| `String` | Java string; merely **one representation** of an XML document |
| `InputStream` / `OutputStream` | XML data as a **byte stream**; must mind XML encoding |
| `Reader` / `Writer` | XML content as a **character stream** |
| `javax.xml.transform.Source` | Input to an XML parser/transformer, e.g., `DOMSource` or `StAXSource` |
| `javax.xml.transform.Result` | Target receiving XML from transformation/serialization, e.g., `DOMResult` or `StreamResult` |
| `ResultSet.getSQLXML(...)` | Reads an SQL XML value from query results |
| `PreparedStatement.setSQLXML(...)` | Binds an `SQLXML` to a SQL statement parameter |
| `SQLXML.free()` | Releases resources of the SQLXML object |

**Do not confuse XML and JDBC SQL:** `SQLXML` serves the SQL XML data type; it does not create tables, does not perform INSERT, does not automatically parse every document, and does not automatically guarantee user XML input is safe.

## 2. What is the contract of `Connection.createSQLXML()`?

Java SE signature:

```java
SQLXML createSQLXML() throws SQLException;
```

This method belongs to `java.sql.Connection` (JDBC 4.0, still supported in Java 26). Per Javadoc:

1. Returns an object implementing `SQLXML` **containing no data yet**.
2. The application must initialize the XML content using one of the interface's write methods.
3. `SQLException` may be thrown if the object cannot be constructed, the Connection is closed, or a database error occurs.
4. `SQLFeatureNotSupportedException` may be thrown if the JDBC driver does not support the SQLXML data type/feature.
5. Creating the object **does not mean storing content in the DB**; the application must bind/execute SQL or use an appropriate update API.
6. An SQLXML object is often a **logical pointer** to database XML data, not a `String` always residing on the Java heap.
7. The resource has a lifecycle and must be freed when no longer needed.

### Typical Flow

```text
Open Connection
    |
    v
createSQLXML() --> uninitialized SQLXML
    |
    +--> setString(xmlText)               [pick 1 of 4]
    +--> setCharacterStream() -> Writer   [pick 1 of 4]
    +--> setBinaryStream()    -> OutputStream
    +--> setResult(Class<? extends Result>)
    |
    v
complete XML / close Writer or OutputStream
    |
    v
PreparedStatement.setSQLXML(index, xml)
    |
    v
executeUpdate() / execute()
    |
    v
SQLXML.free() when finished using
    |
    v
commit/rollback/close connection per transaction policy
```

**Emphasis:** Do not call `setString` and then `setCharacterStream` simultaneously on the same new object; XML write APIs are designed for **single initialization**. Do not call `free` before the driver has consumed the data at execution.

## 3. Object States: writable, readable, freed

The `SQLXML` Javadoc describes a state model. Applications do not have built-in `isWritable` or `isReadable` methods; you must manage usage based on the contract.

### 3.1. Single initialization

A newly created object is the target of one write method:

```java
SQLXML xml = connection.createSQLXML();
xml.setString("<message>Hello</message>");
```

Once `setString` is called, the state transitions **writable → not writable**. Calling `xml.setString(...)` or `xml.setCharacterStream()` again will raise `SQLException` per the state contract.

Similarly, once `setBinaryStream`, `setCharacterStream`, or `setResult` is started, the object is marked **not re-initializable**; do not change your mind halfway through to invoke another write method.

### 3.2. Read at most once

Read methods:

- `getString()`
- `getBinaryStream()`
- `getCharacterStream()`
- `getSource(Class<T>)`

when called transition **readable → not readable**. Therefore:

```java
String once = sqlxml.getString();
// Do not assume calling sqlxml.getString() again is always permitted.
```

JDBC SQLXML **is not** a `String`/`DOM Document` that can be read infinitely many times. If multiple traversals are needed, **materialize** the result from a single read into an application-managed structure, if size and memory requirements permit; or re-query according to an explicit design.

### 3.3. Is reading after writing guaranteed to work?

**Do not rely on it.** Javadoc specifies that after a **write** method is called, the object becomes **not writable**, and the implementation **may** simultaneously transition it to **not readable**. Conversely, calling a read method may also make the object **not writable**.

Thus an `SQLXML` object on which `setString` was called is normally **bound directly** to `PreparedStatement`; there is no need to call `getString` on the same object to "double-check". If you want to verify the text before sending, do so on the source `String`/stream **before** calling `setString`.

> The mock example in section 8 allows one read after initialization solely to demonstrate the test double's state machine. **Do not treat the mock's read-after-write behavior as a promise by every JDBC driver.**

### 3.4. When does the object become invalid?

`free()` releases resources. After `free`, methods other than `free` (or `close` in Java 26+) will throw `SQLException` per Javadoc. Calling `free` again has no further effect per the contract.

```java
sqlxml.free();
// Do not reuse sqlxml.getString(), setString(...), getSource(...), ...
```

The object also has a **transaction/connection** lifecycle: SQLXML is generally valid only within the transaction in which it was created. Do not retain references across connection pool borrows or pass it to another processing thread after the transaction has ended.

## 4. One Initialization Method: `setString`

For small XML or when a valid `String` is already available:

```java
String document = "<invoice><number>42</number></invoice>";
SQLXML xml = connection.createSQLXML();
try {
    xml.setString(document);
    // Bind and execute SQL within valid usage scope.
} finally {
    xml.free();
}
```

This is an **integration snippet**, requiring an open `Connection` and handling/declaring `SQLException`. `setString` does not return content; it assigns an XML representation to the object.

### Advantages

- Easy to use for small documents and safely generated content.
- Data is Java characters, avoiding manual byte/charset handling.
- Suitable when XML was previously produced by DOM/StAX/XSLT/serializer and already verified.

### Limitations

- If the document is large, `String` can consume substantial memory.
- Never concatenate user data directly into XML without escaping.
- A `String` with misplaced angle brackets/ampersands may **not be well-formed XML**.
- The driver may reject invalid XML immediately in `setString`, or **defer the error until `PreparedStatement.execute`**.
- After `setString`, you must not **re-initialize** the same SQLXML with `setCharacterStream` or `setResult`.

### Proper XML Escaping

Do not do:

```java
String unsafe = "<name>" + userInput + "</name>";
```

If `userInput` contains `&`, `<`, or quotes inside an attribute, the XML can become malformed or introduce unintended content.

Use **StAX `XMLStreamWriter`**, a DOM serializer, or a maintained XML library to produce valid text. JDK 17+ example:

```java
StringWriter out = new StringWriter();
XMLStreamWriter writer =
        XMLOutputFactory.newFactory().createXMLStreamWriter(out);
writer.writeStartElement("message");
writer.writeCharacters("Chào & tạm biệt");
writer.writeEndElement();
writer.close();

String xmlText = out.toString();
// "<message>Chào &amp; tạm biệt</message>" in the JDK 24 fixture.
```

This is an **excerpt from the full runnable program in section 8**; requires imports `java.io.StringWriter`, `javax.xml.stream.XMLStreamWriter`, and `XMLOutputFactory`. The `&` is escaped by the serializer to `&amp;`, instead of manually concatenating XML syntax strings.

**Note:** XML escaping is distinct from SQL injection prevention. When saving to the DB, you must still use `PreparedStatement.setSQLXML`; never concatenate escaped XML text into SQL literals.

## 5. Character Stream Initialization: `setCharacterStream()`

When XML is large character data, `setCharacterStream` produces a `Writer` for the application to write XML into the SQLXML:

```java
SQLXML xml = connection.createSQLXML();
try {
    try (Writer writer = xml.setCharacterStream()) {
        writer.write("<message>Chào Việt Nam</message>");
    }
    // Writer is closed; then bind xml and execute SQL.
} finally {
    xml.free();
}
```

This is an integration snippet requiring `java.io.Writer` and an open Connection.

### Mandatory points

- Call `setCharacterStream()` **only once** on a new object.
- Writer accepts **characters**, not raw binary bytes.
- Finish and **close the Writer before executing SQL**; Javadoc states that streams not closed at `execute` may cause `SQLException`.
- Some drivers buffer internally; **a streaming API does not guarantee zero-copy or always O(1) memory**.
- Do not call `setString` after `setCharacterStream` to "finish writing"; the writable state has already been consumed.

### Copying from a Reader

```java
SQLXML xml = connection.createSQLXML();
try {
    try (Reader input = Files.newBufferedReader(path, StandardCharsets.UTF_8);
         Writer output = xml.setCharacterStream()) {
        input.transferTo(output);
    }
    // Bind / execute once stream is complete.
} finally {
    xml.free();
}
```

This is a **snippet**, requiring a `Path` variable `path` and imports `java.nio.file.Files`, `StandardCharsets`, `Reader`, `Writer`. The code does not run standalone without a real Connection and Path.

**Distinguishing the two encoding layers:** `Files.newBufferedReader(..., UTF_8)` decodes the input file's bytes into Java characters. `SQLXML.setCharacterStream()` accepts characters. If an XML declaration specifies a byte encoding incompatible with the content when serialized, you must control the conversion path to avoid conflicts; do not assume the SQLXML Writer automatically generates a matching XML declaration for every source.

## 6. Binary Stream Initialization: `setBinaryStream()`

`SQLXML.setBinaryStream()` returns an `OutputStream` to write bytes representing XML. Per Javadoc, the stream starts at **position 0**. This **differs** from LOB methods such as `Blob.setBytes(pos, ...)` which use 1-based LOB positions.

```java
SQLXML xml = connection.createSQLXML();
try {
    String body = "<message>Xin chào 🌏</message>";
    try (OutputStream output = xml.setBinaryStream()) {
        output.write(body.getBytes(StandardCharsets.UTF_8));
    }
    // Bind and execute SQL after the output stream closes.
} finally {
    xml.free();
}
```

This is an integration snippet requiring `OutputStream`/`StandardCharsets` imports.

### How important is XML encoding?

With `setBinaryStream`, you pass **bytes**. XML encoding is interpreted under XML 1.0 rules (including the XML declaration when present). When using UTF-8, keep the text and XML declaration consistent:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Xin chào</message>
```

Do not blindly convert `String.getBytes()` using the **default charset**, which varies across environments. Use `StandardCharsets.UTF_8` when the data is defined as UTF-8. If the stream has an XML declaration differing from the actual charset, the driver/parser may report an error or misread it.

### When should binary stream not be used?

If the data source is already a Java `String`/`Reader` and you do not need byte-level control, using `setString` or `setCharacterStream` generally avoids encoding mistakes more easily. If the XML is a large file already produced in an explicit byte encoding and you do not want to load it all into a String, `setBinaryStream` is more appropriate.

**Do not use `setBinaryStream()` to send an image file or JSON** and treat it as XML; the SQL XML type requires XML content, unlike BLOB.

## 7. `setResult` and `getSource`: DOM, SAX, StAX, Stream

`SQLXML` integrates with Java XML processing APIs:

```java
<T extends Result> T setResult(Class<T> resultClass) throws SQLException;
<T extends Source> T getSource(Class<T> sourceClass) throws SQLException;
```

These are **API signatures**, not methods the app needs to re-implement.

### 7.1. Source/Result types

| Group | Read with `getSource` | Write with `setResult` |
| --- | --- | --- |
| DOM | `DOMSource.class` | `DOMResult.class` |
| SAX | `SAXSource.class` | `SAXResult.class` |
| StAX | `StAXSource.class` | `StAXResult.class` |
| Stream | `StreamSource.class` | `StreamResult.class` |

Per Javadoc, a driver supporting SQLXML must provide at least these minimum `Source`/`Result` types; when `null` is passed, the implementation may choose a vendor-specific type.

**Do not treat `getSource` as a "harmless preview":** it is a **read API** that can transition the object to not readable. `setResult` is a **write API** that consumes the object's initialization capability.

### 7.2. Writing a DOM Document

**Integration** example with a prepared `org.w3c.dom.Document`:

```java
SQLXML xml = connection.createSQLXML();
try {
    DOMResult result = xml.setResult(DOMResult.class);
    result.setNode(document);
    // Once Result data is complete, bind XML and execute SQL.
} finally {
    xml.free();
}
```

Requires importing `javax.xml.transform.dom.DOMResult` and a valid `document` variable. `SQLXML` may be implemented by the driver as optimized XML; `setResult` can avoid unnecessary text serialization. There is no guarantee that all drivers achieve identical performance.

### 7.3. Reading via DOMSource

```java
DOMSource source = xmlFromDb.getSource(DOMSource.class);
Document doc = (Document) source.getNode();
// Use doc while still within valid processing scope.
```

This is a snippet requiring `xmlFromDb` read from a ResultSet and corresponding DOM imports. Reading via `getSource` is a **way of consuming** the data; do not also call `getString` on the same object assuming it is always allowed.

### 7.4. StAX and large XML streams

For large data, `StAXSource`/`StAXResult` enables event-stream processing, depending on the driver. However, mind:

- Close/complete `XMLStreamWriter` before binding/executing.
- Ensure the parser/transformer no longer holds references to a closed stream.
- Avoid materializing the full DOM if the XML file is large.
- Configure parsers against XXE/DTD/external entities for untrusted XML.

There is no rule that `setResult(StAXResult.class)` is always fastest. Measure with your real driver/DB, XML size, parse/validation level, and system.

## 8. Complete Java 17+ Example: SQLXML Lifecycle Mock

The following standalone example uses standard `java.sql.Connection` and `SQLXML` interfaces while creating an **in-memory test double** in place of a database. It intentionally simulates:

- `createSQLXML()` creates a new object.
- The object can only be **initialized once**.
- Calling `getString`/`getCharacterStream`/`getBinaryStream` reads **once**.
- Reading when uninitialized or when a write stream is still open is rejected in the mock.
- `free` is idempotent; reading again after `free` raises `SQLException`.
- `Connection.close` prevents the Connection from creating further SQLXMLs.
- StAX properly escapes `&` when generating XML text.

**This is not a JDBC driver.** The mock fixture does not implement `getSource` and `setResult` and instead throws `SQLFeatureNotSupportedException` to keep the example focused on lifecycle. For a **real driver supporting SQL XML**, Javadoc requires `SQLXML` methods to be fully implemented; do not take the mock's missing methods as the rule for drivers. The mock chooses to allow **one read after writing** to verify the data, whereas Javadoc allows a real driver **not to support read-after-write**.

### 8.1. Structure

```text
sqlxml-demo/
└── SqlXmlLifecycleDemo.java
```

No JDBC driver or DB configuration is needed; only JDK 17+.

### 8.2. Complete `SqlXmlLifecycleDemo.java` File

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;
import javax.xml.transform.Result;
import javax.xml.transform.Source;

public final class SqlXmlLifecycleDemo {
    private static final class MemorySQLXML implements SQLXML {
        private String data;
        private boolean initialized;
        private boolean writing;
        private boolean read;
        private boolean freed;

        private void active() throws SQLException {
            if (freed) throw new SQLException("SQLXML was freed");
        }
        private void beginWrite() throws SQLException {
            active();
            if (initialized) throw new SQLException("SQLXML already initialized");
            initialized = true;
        }
        private String readOnce() throws SQLException {
            active();
            if (!initialized || writing || read) {
                throw new SQLException("SQLXML is not readable");
            }
            read = true;
            return data;
        }

        @Override public void free() {
            freed = true;
            data = null;
            writing = false;
        }
        @Override public void setString(String value) throws SQLException {
            beginWrite();
            data = value;
        }
        @Override public String getString() throws SQLException {
            return readOnce();
        }
        @Override public Writer setCharacterStream() throws SQLException {
            beginWrite();
            writing = true;
            return new StringWriter() {
                private boolean closed;
                @Override public void close() {
                    if (!closed) {
                        data = toString();
                        writing = false;
                        closed = true;
                    }
                }
            };
        }
        @Override public OutputStream setBinaryStream() throws SQLException {
            beginWrite();
            writing = true;
            return new ByteArrayOutputStream() {
                private boolean closed;
                @Override public void close() throws IOException {
                    if (!closed) {
                        super.close();
                        data = new String(toByteArray(), StandardCharsets.UTF_8);
                        writing = false;
                        closed = true;
                    }
                }
            };
        }
        @Override public Reader getCharacterStream() throws SQLException {
            return new StringReader(readOnce());
        }
        @Override public InputStream getBinaryStream() throws SQLException {
            return new ByteArrayInputStream(
                    readOnce().getBytes(StandardCharsets.UTF_8));
        }
        @Override public <T extends Source> T getSource(Class<T> kind)
                throws SQLException {
            throw new SQLFeatureNotSupportedException("Test double: getSource");
        }
        @Override public <T extends Result> T setResult(Class<T> kind)
                throws SQLException {
            throw new SQLFeatureNotSupportedException("Test double: setResult");
        }
    }

    private static Connection memoryConnection() {
        final boolean[] closed = {false};
        return (Connection) Proxy.newProxyInstance(
            SqlXmlLifecycleDemo.class.getClassLoader(),
            new Class<?>[] {Connection.class},
            (proxy, method, args) -> {
                String name = method.getName();
                if (name.equals("close")) {closed[0] = true; return null;}
                if (name.equals("isClosed")) return closed[0];
                if (closed[0]) throw new SQLException("Connection is closed");
                if (name.equals("createSQLXML")) return new MemorySQLXML();
                throw new SQLFeatureNotSupportedException(
                        "Test double: " + name);
            });
    }

    @FunctionalInterface
    private interface SqlAction { void run() throws SQLException; }

    private static boolean throwsSqlException(SqlAction action) {
        try { action.run(); return false; }
        catch (SQLException expected) { return true; }
    }
    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        Connection connection = memoryConnection();
        try (connection) {
            SQLXML first = connection.createSQLXML();
            try {
                check("factoryReturnsSQLXML", first instanceof SQLXML);
                check("uninitializedReadFails",
                        throwsSqlException(first::getString));
                first.setString("<note>Xin chào</note>");
                check("secondInitializationFails",
                        throwsSqlException(() -> first.setString("<again/>")));
                check("setStringValue",
                        first.getString().equals("<note>Xin chào</note>"));
                check("repeatedReadFails",
                        throwsSqlException(first::getString));
            } finally { first.free(); }
            first.free();
            check("readAfterFreeFails",
                    throwsSqlException(first::getString));

            SQLXML text = connection.createSQLXML();
            try {
                try (Writer writer = text.setCharacterStream()) {
                    writer.write("<text>Thảo luận</text>");
                    check("readBeforeWriterCloseFails",
                            throwsSqlException(text::getString));
                }
                try (Reader reader = text.getCharacterStream()) {
                    StringWriter copied = new StringWriter();
                    reader.transferTo(copied);
                    check("characterStreamValue",
                            copied.toString().equals("<text>Thảo luận</text>"));
                }
            } finally { text.free(); }

            SQLXML binary = connection.createSQLXML();
            try {
                String payload = "<binary>Tiếng Việt 🌏</binary>";
                try (OutputStream out = binary.setBinaryStream()) {
                    out.write(payload.getBytes(StandardCharsets.UTF_8));
                }
                try (InputStream in = binary.getBinaryStream()) {
                    check("binaryStreamValue",
                            new String(in.readAllBytes(), StandardCharsets.UTF_8)
                                .equals(payload));
                }
            } finally { binary.free(); }

            StringWriter xmlText = new StringWriter();
            XMLStreamWriter xmlWriter =
                    XMLOutputFactory.newFactory().createXMLStreamWriter(xmlText);
            xmlWriter.writeStartElement("message");
            xmlWriter.writeCharacters("Chào & tạm biệt");
            xmlWriter.writeEndElement();
            xmlWriter.close();
            SQLXML escaped = connection.createSQLXML();
            try {
                escaped.setString(xmlText.toString());
                check("staxEscapesMarkup",
                        escaped.getString().contains("Chào &amp; tạm biệt"));
            } finally { escaped.free(); }
        }
        check("connectionClosed", connection.isClosed());
        check("creationAfterCloseFails",
                throwsSqlException(connection::createSQLXML));
    }
}
```

### 8.3. Running the Program

In the directory containing `SqlXmlLifecycleDemo.java`:

```bash
javac --release 17 SqlXmlLifecycleDemo.java
java SqlXmlLifecycleDemo
```

The example uses `java.sql`, `java.xml`, and standard `java.base` classes, requiring no external JARs. The code is compiled with `--release 17` to ensure it does not accidentally use `SQLXML.close()`, which was introduced in JDK 26.

### 8.4. Stdout Verified on OpenJDK 24

```text
factoryReturnsSQLXML=true
uninitializedReadFails=true
secondInitializationFails=true
setStringValue=true
repeatedReadFails=true
readAfterFreeFails=true
readBeforeWriterCloseFails=true
characterStreamValue=true
binaryStreamValue=true
staxEscapesMarkup=true
connectionClosed=true
creationAfterCloseFails=true
```

**12 checks ran and passed.** `check` throws `AssertionError` if the condition is false, so `...=true` is not a default printed result. The program was actually executed with `javac --release 17` and JDK 24 on Windows; temporary test files were deleted.

### 8.5. Interpreting Each Check

| Name | Meaning |
| --- | --- |
| `factoryReturnsSQLXML` | `Connection.createSQLXML` in the mock returns an object implementing `SQLXML`. |
| `uninitializedReadFails` | Mock disallows reading when the object is uninitialized. |
| `secondInitializationFails` | Once `setString` is called, it cannot be re-initialized via another `setString`. |
| `setStringValue` | Mock stores and returns content in one read after write (not guaranteed on all drivers). |
| `repeatedReadFails` | Mock enforces the read-once rule. |
| `readAfterFreeFails` | After `free`, read operations are rejected. |
| `readBeforeWriterCloseFails` | Mock blocks reading while the write writer is still unclosed. |
| `characterStreamValue` | Vietnamese text content is transferred via Writer and Reader. |
| `binaryStreamValue` | XML with Vietnamese text and emoji is transferred as UTF-8 bytes; output matches. |
| `staxEscapesMarkup` | StAX escapes ampersands in XML text to `&amp;`. |
| `connectionClosed` | `Connection` is closed via try-with-resources. |
| `creationAfterCloseFails` | Mock rejects creating SQLXML from a closed Connection. |

**Limitations of the test double:** It simulates only part of JDBC and intentionally forbids certain state transitions. The JDBC specification allows a real driver to make the object **unreadable immediately after writing**. The mock cannot verify SQL XML storage capabilities on PostgreSQL, SQL Server, Oracle, or any specific DBMS; independent integration tests are needed.

## 9. Putting SQLXML into the Database with `PreparedStatement.setSQLXML`

This is an **integration example** and cannot run standalone without a JDBC driver, DB schema, credentials, and a real Connection:

```java
static int saveXml(Connection connection, String document) throws SQLException {
    SQLXML value = connection.createSQLXML();
    try {
        value.setString(document);
        try (PreparedStatement ps = connection.prepareStatement(
                "INSERT INTO xml_documents(payload) VALUES (?)")) {
            ps.setSQLXML(1, value);
            return ps.executeUpdate();
        }
    } finally {
        value.free();
    }
}
```

The method requires imports `java.sql.Connection`, `PreparedStatement`, `SQLXML`, and `SQLException`. Column `xml_documents.payload` must have a compatible XML data type on the DBMS.

### Why use parameter binding?

- `?` is a placeholder for an SQL parameter, assigned via `ps.setSQLXML(1, value)`.
- The XML value is sent through the driver via the appropriate protocol rather than concatenated into the SQL string.
- If the document contains quotes or special XML characters, the SQL statement remains properly parameterized.
- The driver can optimize XML storage/validation for the SQL XML type instead of a plain `VARCHAR` string.

**Do not assume XML data is already validated:** malformed XML can throw `SQLException` at `setString`, `setSQLXML`, or `executeUpdate`, depending on the implementation. The application must handle errors and roll back appropriately.

### The SQL column must exist

DDL for the XML type is **not completely uniform across DBMSs**. Some database systems use `XML`, others have `XMLTYPE` or lack native XML support. Do not copy a sample DDL from DBMS A to DBMS B and think it is "standard JDBC SQL". If the DB lacks an SQL XML type, evaluate text/LOB or another storage approach and the corresponding bind method.

### `createSQLXML` does not automatically INSERT

`Connection.createSQLXML()` creates a JDBC object; **it does not automatically insert a row** into the database. Only when `ps.executeUpdate()` completes successfully and the transaction commits per application rules is the data persisted under the DB contract.

### When to call `free`?

In the snippet above, `free` is inside `finally` and is called **after `executeUpdate` has completed** (or failed). Do not call `free` immediately after `ps.setSQLXML` and before `executeUpdate`, because the driver may only consume the data during statement execution.

## 10. Receiving SQLXML from ResultSet

An SQLXML object does not have to come from `Connection.createSQLXML`. When reading stored data, use:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT payload FROM xml_documents WHERE id = ?")) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            SQLXML xml = rs.getSQLXML(1);
            if (xml != null) {
                try {
                    String text = xml.getString();
                    // Process text (avoid calling getString a second time).
                } finally {
                    xml.free();
                }
            }
        }
    }
}
```

This is an integration snippet requiring a `Connection`, ID, and real SQL schema; it is not part of the simulation program.

### Read only once

After `getString()`, SQLXML has transitioned to **not readable**. If you need to use the content multiple times in the application layer, reuse the `String text` captured from that single read. For very large XML, use `getCharacterStream`/`getBinaryStream` to stream and release after the data has been consumed.

### SQL NULL

`ResultSet.getSQLXML(...)` can return `null` when the SQL column is `NULL`. Check for null before calling `free`/`getString`.

**Do not confuse them:** an uninitialized `SQLXML` from `Connection.createSQLXML()` is different from an SQL `NULL` column; they are not interchangeable. The new object **has no XML value yet**, while SQL NULL is a special database value.

### Transaction lifetime

Javadoc describes SQLXML as typically valid **within the transaction in which it was created**, unless `free` is called earlier. Do not return an `SQLXML` from a repository, close the ResultSet/Connection, and expect upper-layer services to still read it. Read and materialize or stream completely within a valid resource-management scope.

## 11. Lifecycle with Transactions and Connection Pools

In applications with a DataSource/connection pool:

```text
request receives logical Connection handle
      |
      +--> createSQLXML
      |        |
      |        +--> initialize exactly once
      |        +--> close Writer/OutputStream
      |        +--> setSQLXML / execute
      |        +--> free
      |
      +--> commit/rollback when needed
      |
      +--> close logical Connection handle
            (pool decides whether to return to pool or close physically)
```

### Do not retain SQLXML across requests

Avoid caching an `SQLXML` in a singleton or passing the object itself to a background process after the Connection has been returned to the pool. If SQLXML is a locator, it may point to an expired transaction/session.

### Use try-with-resources at the right level

In Java 17, `Connection`, `PreparedStatement`, `ResultSet`, `InputStream`, and `Writer` are `AutoCloseable` types suitable for try-with-resources. However, **SQLXML does not yet extend AutoCloseable in Java 17**; use `free` in `finally`.

```java
try (Connection c = dataSource.getConnection()) {
    SQLXML xml = c.createSQLXML();
    try {
        xml.setString(document);
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setSQLXML(1, xml);
            ps.executeUpdate();
        }
    } finally {
        xml.free();
    }
}
```

This is an **integration snippet** requiring `dataSource`, `document`, and `sql` from the application. If managing transactions manually, add `commit`/`rollback` properly; try-with-resources only closes the Connection, it does not implement your desired transaction policy.

### `free` can throw SQLException

Sometimes both the main operation and `free` fail. Using `finally` directly, a cleanup exception can mask the original error. In production, handle/record suppressed exceptions properly (or use AutoCloseable management when targeting JDK 26+), and never silently ignore all release errors.

## 12. Important JDK 26 Change: `SQLXML extends AutoCloseable`

**Java SE 26/JDBC 4.5** added `AutoCloseable` to several SQL types, including **`SQLXML`**. Its default `close()` method calls `free()`.

| Compilation target | Is SQLXML directly AutoCloseable? | How to manage |
| --- | --- | --- |
| **Java 17–25** | **No** | `SQLXML.free()` in `finally` |
| **Java 26+** | **Yes**; `close()` calls `free()` by default | Can use `try (SQLXML x = ...)`; `free` remains valid |

### 12.1. Code running on Java 17 and later

```java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString(document);
    // Bind and execute SQL.
} finally {
    xml.free();
}
```

This approach maintains Java 17/21/24 compatibility and remains valid in JDK 26.

### 12.2. Code for JDK 26+ only

```java
// Compiles only when targeting Java 26 or higher.
try (SQLXML xml = connection.createSQLXML()) {
    xml.setString(document);
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setSQLXML(1, xml);
        ps.executeUpdate();
    }
}
// Automatically calls close() -> free().
```

This illustrates **JDK 26+**, and is not compiled in the Java 17 fixture of section 8. If compiled with `javac --release 17`, `try(SQLXML ...)` **will not compile**, because Java 17's SQLXML does not implement `AutoCloseable`.

### 12.3. Do not misinterpret "AutoCloseable" as "auto-save"

`close`/`free` only releases SQLXML resources; it does not automatically INSERT/UPDATE, COMMIT, or manage the `Connection` lifecycle for you. Place the try-with-resources block **so that the SQL statement has already consumed the data before the SQLXML is closed**.

Current references: [Oracle JDK 26 Release Notes — Add JDBC 4.5 MR Support](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html); [Java SE 26 — `SQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html).

## 13. XML Security: XXE, Entity Expansion, DTD, and Input Validation

`Connection.createSQLXML` is a **storage API**, not an XML security filter. If receiving XML from an untrusted source, a separate policy is required before processing/parsing.

### 13.1. When is there an XXE risk?

XML parsers/transformers can be configured to allow loading external entities, external DTDs, or resources via URLs/file systems. Malicious XML can request unauthorized resource reads or consume huge amounts of CPU/memory via entity expansion.

**Do not infer:** that because JDBC accepted an `SQLXML`, the XML has been checked against XXE. Whenever the application invokes a parser, configure JAXP/StAX/SAX/DOM securely according to the trust model and library version.

### 13.2. Current guidelines

- For untrusted XML data, **restrict or disable DTDs/external entities** when there is no business reason to enable them.
- Use `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` with appropriate scope; consider `FEATURE_SECURE_PROCESSING` and parser limits.
- For DOM, configure `DocumentBuilderFactory` before parsing; for StAX, configure `XMLInputFactory` before creating the reader.
- Avoid letting the parser automatically open URLs or files from untrusted XML. Apply size, nesting depth, and processing time limits.
- Do not assume `getSource(DOMSource.class)` always uses an application-controlled parser; the implementation may use its own parsing logic. If strict XML security policy is needed, read the stream and parse with an application-configured parser.
- XML escaping in content/attributes requires a serializer library; do not concatenate user input directly into raw XML.
- Security configurations must be tested per JDK/provider; do not assume a feature URI is supported identically by every external XML implementation.

### 13.3. DOM parser configuration snippet

This is an **illustrative snippet** for untrusted XML, not part of the SQLXML mock program:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
factory.setXIncludeAware(false);

DocumentBuilder parser = factory.newDocumentBuilder();
Document document = parser.parse(inputStream);
```

Requires imports from `javax.xml.parsers`, `javax.xml.XMLConstants`, `org.w3c.dom`, and `InputStream`. When an XML factory provider does not support a property/feature, **handle configuration errors explicitly** instead of continuing to parse without protection; on modern bundled JDKs, the settings above can be applied. This does not imply this snippet defends against all XML attacks; you must still bound sizes and handle XSLT/schemas separately when present.

## 14. Error States and Diagnostics

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` at `createSQLXML` | Driver does not support SQL XML type/factory | Check DBMS, driver version, schema |
| `SQLException` when creating SQLXML from Connection | Connection closed or database error | Check logical connection, network, transaction |
| `SQLException` on second `setString` call | Object already initialized, not writable | Create a **new SQLXML** for new content |
| `SQLException` on second `getString` call | Object is already not readable | Materialize from the first read; do not call again |
| Unreadable right after writing | Implementation marks object not readable on set | Bind directly to PreparedStatement; do not use read-after-write |
| `SQLException` on execute with write stream | Writer/OutputStream/Result not completed or XML invalid | Close stream/result before execute; inspect XML input |
| `SQLException` when used after `free` | SQLXML has expired | Do not reuse; create a new object |
| Vietnamese diacritics corrupted in XML | Byte encoding/charset declaration mismatch | Check `setString` vs `setBinaryStream` and actual encoding |
| Query returns `null` | XML column is SQL NULL | Check `rs.getSQLXML(index) != null` |
| Out-of-memory during `getString` | Materializing a huge document | Use Reader/InputStream/Source by design |
| XXE/DTD file access | Parser not locked down per trust model | Secure XML parser settings and input limits |
| XML text differs after reading | Driver/DB may canonicalize/re-serialize XML | Check XML semantics; do not rely on exact whitespace when DB optimizes |
| SQLXML "alive" after Connection close is unstable | Locator/transaction lifetime ended | Process within connection scope |
| `try (SQLXML ...)` fails to compile with `--release 17` | SQLXML only extends AutoCloseable from JDK 26 | Use `free()` when targeting Java 17–25 |

### XML validation can happen late

Some drivers evaluate the XML value at the set step; others defer until `ps.executeUpdate`/`execute`. Therefore, success of `xml.setString(raw)` **does not prove the SQL XML is valid or accepted by the database**. If business logic needs to ensure well-formed XML before sending, validate with a secure parser with resource bounds.

### Transaction rollback is not SQLXML.free

`rollback` undoes changes in the transaction per DB semantics. `free` cleans up the Java/JDBC resources representing SQLXML. They are **two distinct responsibilities**. Use both properly as needed; do not replace `rollback` with `free` or vice versa.

## 15. Comparing SQLXML, CLOB, and JSON

| Type | Content | Characteristics |
| --- | --- | --- |
| `SQLXML` | XML document/value per SQL XML type | Has XML-specific JDBC APIs, `Source`/`Result`, and dedicated state/lifetime |
| `Clob` | Large character data | Does not inherently parse/validate XML or provide XML query semantics |
| `NClob` | Character large object for national character SQL type | Not synonymous with XML; differs from `SQLXML` |
| `String` / `VARCHAR` | Text string | Lacks locator lifecycle and XML-specific interface |
| Native JSON/SQL JSON | JSON per DB schema/driver support | Not XML; storing JSON via SQLXML is a type mismatch |

If the DB does not support native XML, you can consider storing XML text in `CLOB`/`VARCHAR` matching the schema, but doing so **does not create an SQLXML type** and does not add database XML storage/indexing/XQuery. The right choice depends on application requirements, driver, and DBMS.

**Reminder:** The topic here is `Connection.createSQLXML` and the **SQLXML lifecycle**, not an article covering all XML databases or parser frameworks.

## 16. Production Checklist

1. Confirm the database and driver support the **SQL XML data type** and `Connection.createSQLXML()`.
2. Prepare the real DDL/schema; do not assume every DBMS declares the XML type identically.
3. Keep the Connection open throughout creation, initialization, and SQL bind/execute.
4. **Create an empty object** with `createSQLXML`; do not think it already stores data.
5. Choose **one** initialization path: String, character stream, binary stream, or Result.
6. Completely close **Writer/OutputStream** before calling `PreparedStatement.execute`.
7. Do not call two `set...` methods on the same SQLXML; if content needs to change, create a new object.
8. Do not read SQLXML multiple times or read after `free`; use materialized data if truly needed.
9. Do not assume every driver allows reading back the same SQLXML after initializing it for writing.
10. Use placeholders with `PreparedStatement.setSQLXML`; never concatenate XML text into SQL strings.
11. Use a StAX/DOM serializer to escape XML when constructing documents from user data.
12. Determine the proper encoding when choosing binary streams; for text streams use characters.
13. When receiving untrusted XML, configure parsers/transformers securely against XXE and bound resources.
14. Do not allow the parser to automatically fetch unauthorized external DTDs/schemas/files.
15. Read `ResultSet.getSQLXML` within the ResultSet, Connection, and transaction scope; check for SQL NULL.
16. Use `free()` in `finally` for Java 17–25; JDK 26+ has `AutoCloseable.close()`.
17. Manage `Connection`/`PreparedStatement`/`ResultSet` separately; `free` does not replace `commit/rollback`.
18. Use streams for large XML; avoid `getString` if memory pressure is a risk.
19. When changing JDBC driver/version, re-verify `getSource`/`setResult` and XML optimization behavior.
20. Test XML strings containing Vietnamese Unicode, supplementary code points, and entity escaping.
21. Write integration tests for malformed XML, DTD/XXE, SQL NULL, transaction rollback, timeout, and connection close.
22. Distinguish **mock behavior** from **driver/database behavior**; never claim a test double verifies a real DB.

## 17. Practice Exercises

### Exercise 1 — Single initialization

In `SqlXmlLifecycleDemo`, try calling `first.setString("<again/>")` after the first set. The program already includes the assertion `secondInitializationFails=true`. Explain why the object is no longer writable, and fix the business flow by **creating a new SQLXML** if you want to send a second document.

### Exercise 2 — Single read

Run `getString` twice on the same instance in the mock; explain the assertion `repeatedReadFails=true`. With a real driver, choose one `getString` or `getCharacterStream`; if two different processing passes are needed, reuse the same materialized `String`/stream in a controlled manner.

### Exercise 3 — Unclosed stream

Try reading the mock while `Writer` is still open, observing `readBeforeWriterCloseFails=true`. With a real database, the critical question is **whether the stream was closed before `PreparedStatement.execute`**, not whether the driver allows read-back.

### Exercise 4 — Unicode and escaping

Replace the text with `"Tên <Phương> & bạn"` and generate XML using `XMLStreamWriter.writeCharacters`. Observe `<` becoming `&lt;` and `&` becoming `&amp;` inside element content; verify the original text can be recovered via a secure parser.

### Exercise 5 — Reading from a real database

Create a table with an XML column using the exact syntax of your DB, write via `PreparedStatement.setSQLXML`, read via `ResultSet.getSQLXML`, and verify **XML semantics**. Byte-for-byte XML serialization equality is not required since the DB/driver may optimize the representation.

### Exercise 6 — Comparing Java targets

Compile the main program with `javac --release 17`; try the `try (SQLXML x = ...)` snippet from section 12 with a JDK 26 compiler target. Explain the `AutoCloseable` difference across API versions and why `free()` remains useful in projects running across multiple Java versions.

### Exercise 7 — Handling untrusted XML

Create XML with an unexpected `DOCTYPE` declaration and use a securely configured parser to test blocking the DTD. Do not run tests reading real files/network outside a controlled test environment. The goal is to recognize that **SQLXML is solely the JDBC mapping layer**, not an XXE defense layer.

## 18. Self-Check Questions

**1. Does `Connection.createSQLXML()` put XML content into the DB immediately?**

No. It creates an empty `SQLXML` object; you must initialize its content and bind/execute SQL.

**2. Which write methods can be used to initialize SQLXML?**

`setString`, `setCharacterStream`, `setBinaryStream`, and `setResult`. Choose **one** path on a new object.

**3. After `setString`, should you call `setString` a second time to change the value?**

No. SQLXML is already not writable; create a new instance if a different value is needed.

**4. After calling `getString` once, should you call `getBinaryStream` to read again?**

Do not rely on it. Under the SQLXML model, the read API has already consumed the readable state. To reuse it, materialize the data from the first read.

**5. Can an SQLXML created for writing always be read back via `getString` before binding?**

No. The implementation may mark it not readable as soon as writing begins. Use the source data for inspection and bind SQLXML directly.

**6. What does `free` mean?**

It releases the `SQLXML`'s resources, rendering the object unusable (except `free`/`close` depending on JDK). It does not commit/roll back transactions.

**7. Why must OutputStream/Writer be closed before execute?**

Because an open stream can leave XML data incomplete; Javadoc states `SQLException` when executing with unclosed XML streams.

**8. Can Java 17 use `try (SQLXML xml = connection.createSQLXML())`?**

No, SQLXML only extends `AutoCloseable` starting in JDK 26; Java 17 requires explicit `free`.

**9. How does `ResultSet.getSQLXML` differ from `Connection.createSQLXML`?**

`getSQLXML` reads a value from the DB; `createSQLXML` creates a new empty object for writing.

**10. If you need to inspect XML multiple times, what should you do?**

Fetch it once into a `String`/DOM or other structure if size allows, then use the app-owned representation; do not repeatedly read SQLXML.

**11. Can you pass a JPEG image into SQLXML's `setBinaryStream`?**

There is no valid reason to: it expects XML bytes following XML encoding rules, not arbitrary binary data. For images, consider BLOB/object storage.

**12. Is XML with a DTD and external entity automatically safe just because it is stored via SQLXML?**

No. Parsers/transformers may still need configuration to prevent XXE, block external resources, and bound size/nesting.

**13. Does a newly created SQLXML live forever after Connection/transaction close?**

Never assume that. It may be a locator, valid per Javadoc within the transaction in which it was created. Process within its lifetime and `free` in time.

**14. Does `setSQLXML` automatically escape XML text?**

It binds an SQL parameter, not an XML serializer. You must construct well-formed XML and escape content using an XML API beforehand.

**15. What should you do if a driver does not support createSQLXML?**

Catch `SQLFeatureNotSupportedException`, check the DB schema/driver, and choose storing text or another data type **if business requirements permit**, without silently misusing types.

**16. Which Source/Result types are standardly supported?**

DOM, SAX, StAX, and Stream variants are specified in the Java SE `SQLXML` Javadoc. Do not pass arbitrary classes outside the `Source`/`Result` hierarchy.

## Current Official Documentation

- [Oracle Java SE 26 — `java.sql.Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createSQLXML`, error conditions, connection lifetime.
- [Oracle Java SE 26 — `java.sql.SQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): full state model, streams, `setString`, `getString`, `getSource`, `setResult`, `free`, and `close`.
- [Oracle Java SE 17 — `SQLXML`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): reference confirming Java 17 does not extend AutoCloseable; `free` is the compatible cleanup path.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML`, bind parameters, execute.
- [Oracle Java SE 26 — `ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML`, SQL NULL.
- [Oracle Java SE 26 — `SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): driver may not support the SQL XML type.
- [Oracle Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): JDBC error handling.
- [Oracle JDK 26 Release Notes — JDBC 4.5 MR](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): `SQLXML`/`Blob`/`Clob`/`NClob` newly supporting `AutoCloseable`.
- [Oracle Java SE 26 — `XMLStreamWriter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): writing XML via StAX with escaping.
- [Oracle Java SE 26 — `XMLConstants`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): handling external resource access and secure XML processing.
- [Oracle Java SE 26 — `DocumentBuilderFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): configurable XML parser.
- [Oracle Java SE 26 — `javax.xml.transform.Source`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/Source.html), [`Result`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/Result.html): XML source/result API.

**Takeaway:** `Connection.createSQLXML()` creates a **new SQLXML with no XML value yet**. **Pick one write method**, close the stream/Result before SQL execution, **bind via `PreparedStatement.setSQLXML`**, and then **release with `free()`** in Java 17+. SQLXML has **single-read/single-write** state, often depends on the connection/transaction, and is not a reusable String. Starting in **Java 26**, `SQLXML` supports `AutoCloseable.close()` for try-with-resources cleanup; that does not change single-initialization, SQL execution, or XML security rules.
